
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        AWS_REGION = 'us-east-1'

        ECR_REPO = 'python-ui-app'
        ECS_CLUSTER = 'python-ui-cluster'
        ECS_SERVICE = 'python-ui-service'
        TASK_FAMILY = 'python-ui-task'

        EXECUTION_ROLE = 'python-ui-execution-role'
        TASK_ROLE = 'python-ui-task-role'

        CONTAINER_NAME = 'python-ui-container'
        CONTAINER_PORT = '8501'

        IMAGE_TAG = "build-${BUILD_NUMBER}"
    }

    stages {

        stage('Checkout GitHub') {
            steps {
                checkout scm
                echo 'GitHub code downloaded successfully'
            }
        }

        stage('Check Tools') {
            steps {
                // Check that the required tools are installed.
                sh '''
                    set -e
                    docker --version
                    aws --version
                    jq --version
                '''

                // Inject the Jenkins-stored AWS credentials for this command.
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e
                        echo "Checking AWS authentication..."
                        aws sts get-caller-identity
                    '''
                }
            }
        }

        stage('Create ECR Repository') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        ACCOUNT_ID=$(aws sts get-caller-identity \
                            --query Account --output text)

                        if ! aws ecr describe-repositories \
                            --repository-names "$ECR_REPO" \
                            >/dev/null 2>&1; then

                            aws ecr create-repository \
                                --repository-name "$ECR_REPO"
                        fi

                        ECR_URI="$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO"

                        echo "ECR Repository: $ECR_URI"
                    '''
                }
            }
        }

        stage('Docker Build') {
            steps {
                sh '''
                    set -e

                    docker build \
                        -t $ECR_REPO:$IMAGE_TAG .

                    echo "Docker image built successfully"
                '''
            }
        }

        stage('Push Image to ECR') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        ACCOUNT_ID=$(aws sts get-caller-identity \
                            --query Account --output text)

                        ECR_URI="$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO"

                        aws ecr get-login-password \
                            --region "$AWS_REGION" | \
                            docker login \
                            --username AWS \
                            --password-stdin "$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"

                        docker tag \
                            $ECR_REPO:$IMAGE_TAG \
                            $ECR_URI:$IMAGE_TAG

                        docker push $ECR_URI:$IMAGE_TAG

                        echo "Image pushed to ECR"
                    '''
                }
            }
        }

        stage('Create IAM Roles') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        cat > trust-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Service": "ecs-tasks.amazonaws.com"
    },
    "Action": "sts:AssumeRole"
  }]
}
EOF

                        # Create execution role if missing

                        if ! aws iam get-role \
                            --role-name "$EXECUTION_ROLE" \
                            >/dev/null 2>&1; then

                            aws iam create-role \
                                --role-name "$EXECUTION_ROLE" \
                                --assume-role-policy-document file://trust-policy.json
                        fi

                        aws iam attach-role-policy \
                            --role-name "$EXECUTION_ROLE" \
                            --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy

                        # Create task role if missing

                        if ! aws iam get-role \
                            --role-name "$TASK_ROLE" \
                            >/dev/null 2>&1; then

                            aws iam create-role \
                                --role-name "$TASK_ROLE" \
                                --assume-role-policy-document file://trust-policy.json
                        fi

                        echo "IAM roles are ready"

                        sleep 10
                    '''
                }
            }
        }

        stage('Create ECS Cluster') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        if ! aws ecs describe-clusters \
                            --clusters "$ECS_CLUSTER" \
                            --query 'clusters[?status==`ACTIVE`]' \
                            --output text | grep -q "$ECS_CLUSTER"; then

                            aws ecs create-cluster \
                                --cluster-name "$ECS_CLUSTER"
                        fi

                        echo "ECS cluster is ready"
                    '''
                }
            }
        }

        stage('Create Security Group') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        VPC_ID=$(aws ec2 describe-vpcs \
                            --filters Name=is-default,Values=true \
                            --query 'Vpcs[0].VpcId' \
                            --output text)

                        if [ "$VPC_ID" = "None" ] || [ -z "$VPC_ID" ]; then
                            echo "No default VPC found. Create a VPC and public subnet first."
                            exit 1
                        fi

                        SG_ID=$(aws ec2 describe-security-groups \
                            --filters \
                            Name=vpc-id,Values="$VPC_ID" \
                            Name=group-name,Values=python-ui-sg \
                            --query 'SecurityGroups[0].GroupId' \
                            --output text)

                        if [ "$SG_ID" = "None" ]; then

                            SG_ID=$(aws ec2 create-security-group \
                                --group-name python-ui-sg \
                                --description "Streamlit ECS access" \
                                --vpc-id "$VPC_ID" \
                                --query GroupId \
                                --output text)

                        fi

                        aws ec2 authorize-security-group-ingress \
                            --group-id "$SG_ID" \
                            --protocol tcp \
                            --port 8501 \
                            --cidr 0.0.0.0/0 \
                            2>/dev/null || true

                        echo "Security Group: $SG_ID"
                    '''
                }
            }
        }

        stage('Register Task Definition') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        ACCOUNT_ID=$(aws sts get-caller-identity \
                            --query Account --output text)

                        ECR_URI="$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO"

                        EXECUTION_ARN=$(aws iam get-role \
                            --role-name "$EXECUTION_ROLE" \
                            --query Role.Arn --output text)

                        TASK_ARN=$(aws iam get-role \
                            --role-name "$TASK_ROLE" \
                            --query Role.Arn --output text)

                        aws logs create-log-group \
                            --log-group-name "/ecs/$TASK_FAMILY" \
                            2>/dev/null || true

                        cat > task-definition.json <<EOF
{
  "family": "$TASK_FAMILY",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "256",
  "memory": "512",
  "executionRoleArn": "$EXECUTION_ARN",
  "taskRoleArn": "$TASK_ARN",
  "containerDefinitions": [
    {
      "name": "$CONTAINER_NAME",
      "image": "$ECR_URI:$IMAGE_TAG",
      "essential": true,
      "portMappings": [
        {
          "containerPort": 8501,
          "protocol": "tcp"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/$TASK_FAMILY",
          "awslogs-region": "$AWS_REGION",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
EOF

                        aws ecs register-task-definition \
                            --cli-input-json file://task-definition.json

                        echo "Task definition registered"
                    '''
                }
            }
        }

        stage('Deploy ECS Service') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    sh '''
                        set -e

                        VPC_ID=$(aws ec2 describe-vpcs \
                            --filters Name=is-default,Values=true \
                            --query 'Vpcs[0].VpcId' \
                            --output text)

                        SUBNET_ID=$(aws ec2 describe-subnets \
                            --filters \
                            Name=vpc-id,Values="$VPC_ID" \
                            Name=state,Values=available \
                            --query 'Subnets[?MapPublicIpOnLaunch==`true`]|[0].SubnetId' \
                            --output text)

                        if [ "$SUBNET_ID" = "None" ] || [ -z "$SUBNET_ID" ]; then
                            echo "No public subnet found. Configure a public subnet with an internet gateway."
                            exit 1
                        fi

                        SG_ID=$(aws ec2 describe-security-groups \
                            --filters \
                            Name=vpc-id,Values="$VPC_ID" \
                            Name=group-name,Values=python-ui-sg \
                            --query 'SecurityGroups[0].GroupId' \
                            --output text)

                        if aws ecs describe-services \
                            --cluster "$ECS_CLUSTER" \
                            --services "$ECS_SERVICE" \
                            --query 'services[?status==`ACTIVE`]' \
                            --output text | grep -q "$ECS_SERVICE"; then

                            aws ecs update-service \
                                --cluster "$ECS_CLUSTER" \
                                --service "$ECS_SERVICE" \
                                --task-definition "$TASK_FAMILY" \
                                --force-new-deployment

                        else

                            aws ecs create-service \
                                --cluster "$ECS_CLUSTER" \
                                --service-name "$ECS_SERVICE" \
                                --task-definition "$TASK_FAMILY" \
                                --desired-count 1 \
                                --launch-type FARGATE \
                                --network-configuration \
                                "awsvpcConfiguration={subnets=[$SUBNET_ID],securityGroups=[$SG_ID],assignPublicIp=ENABLED}"

                        fi

                        echo "Waiting for ECS service to stabilize..."

                        aws ecs wait services-stable \
                            --cluster "$ECS_CLUSTER" \
                            --services "$ECS_SERVICE"

                        echo "ECS deployment successful"
                    '''
                }
            }
        }

        stage('Get Public IP') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-credentials'
                ]]) {
                    script {
                        def publicIP = sh(
                            script: '''
                                set -e

                                TASK_ARN=$(aws ecs list-tasks \
                                    --cluster "$ECS_CLUSTER" \
                                    --service-name "$ECS_SERVICE" \
                                    --desired-status RUNNING \
                                    --query 'taskArns[0]' \
                                    --output text)

                                if [ "$TASK_ARN" = "None" ]; then
                                    echo "No running task found" >&2
                                    exit 1
                                fi

                                ENI_ID=$(aws ecs describe-tasks \
                                    --cluster "$ECS_CLUSTER" \
                                    --tasks "$TASK_ARN" \
                                    --query "tasks[0].attachments[0].details[?name=='networkInterfaceId'].value | [0]" \
                                    --output text)

                                aws ec2 describe-network-interfaces \
                                    --network-interface-ids "$ENI_ID" \
                                    --query 'NetworkInterfaces[0].Association.PublicIp' \
                                    --output text
                            ''',
                            returnStdout: true
                        ).trim()

                        env.DEPLOYED_PUBLIC_IP = publicIP

                        echo "======================================"
                        echo "APPLICATION DEPLOYED SUCCESSFULLY"
                        echo "PUBLIC IP: http://${publicIP}:8501"
                        echo "======================================"
                    }
                }
            }
        }
    }

    post {
        success {
            echo 'CI/CD Pipeline Completed Successfully!'
            echo "Application URL: http://${env.DEPLOYED_PUBLIC_IP}:8501"
        }

        failure {
            echo 'Pipeline failed. Check Jenkins console output.'
        }

        always {
            sh 'docker image prune -f || true'
        }
    }
}
